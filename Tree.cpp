#include "Tree.h"
#include <iostream>
#include <limits>
#include <queue>
#include <stack>

RbTree::RbTree() : root(nil) {}
RbTree::~RbTree() { this->clear(); }
RbTree::RbTree(const RbTree &other) : root(nil) {
    std::queue<TreeNode *> queue;
    queue.push(other.root);
    while (!queue.empty()) {
        TreeNode *curr = queue.front();
        queue.pop();
        if (curr != nil) {
            this->insert(curr->value);
            queue.push(curr->left);
            queue.push(curr->right);
        }
    }
}
RbTree &RbTree::operator=(const RbTree &other) {
    if (this == &other) {
        return *this;
    }

    RbTree temp(other);
    mySwap(this->root, temp.root);
    return *this;
}

// oprations:

void RbTree::replaceNode(TreeNode *OldOne, TreeNode *NewOne) {
    TreeNode *parent = OldOne->parent;
    NewOne->parent = parent;
    if (parent == nil) {
        this->root = NewOne;
        return;
    }
    if (OldOne == parent->left) {
        parent->left = NewOne;
    } else {
        parent->right = NewOne;
    }
}

void RbTree::leftRotate(TreeNode *node) {
    if (node == nil) {
        return;
    }
    TreeNode *right = node->right;
    if (right == nil) {
        return;
    }
    replaceNode(node, right);
    node->right = right->left;
    if (right->left != nil) {
        right->left->parent = node;
    }
    right->left = node;
    node->parent = right;
}

void RbTree::rightRotate(TreeNode *node) {

    if (node == nil) {
        return;
    }
    TreeNode *left = node->left;
    if (left == nil) {
        return;
    }
    replaceNode(node, left);
    node->left = left->right;
    if (left->right != nil) {
        left->right->parent = node;
    }
    left->right = node;
    node->parent = left;
}

void RbTree::rotate(TreeNode *node, Side side) {
    if (side == Side::left) {
        leftRotate(node);
    } else {
        rightRotate(node);
    }
}

RbTree::TreeNode *RbTree::find(const int v) {
    TreeNode *curr = this->root;
    while (curr != nil && curr->value != v) {
        if (curr->value > v) {
            curr = curr->left;
        } else {
            curr = curr->right;
        }
    }

    return curr;
}

void RbTree::clear() {
    std::queue<TreeNode *> queue;
    queue.push(this->root);
    while (!queue.empty()) {
        TreeNode *curr = queue.front();
        queue.pop();
        if (curr != nil) {
            queue.push(curr->left);
            queue.push(curr->right);
            delete (curr);
        }
    }
    this->root = nil;
}

void RbTree::insertFix(TreeNode *node) {
    switch (checkInsert(node)) {
    case (InsertCase::nodeIsNil):
        return;
    case (InsertCase::nodeIsRoot):
        node->color = Color::black;
        return;
    }

    insertContext ctx = insertContext(node);
    if (ctx.parent->color == Color::black) {
        return;
    }

    if (ctx.uncle->color == Color::red) {
        ctx.grandparent->color = Color::red;
        ctx.uncle->color = Color::black;
        ctx.parent->color = Color::black;
        return insertFix(ctx.grandparent);
    }

    if (ctx.side != ctx.parentSide) {
        rotate(ctx.parent, oppoSide(ctx.side));

        mySwap(node, ctx.parent);
    }
    rotate(ctx.grandparent, oppoSide(ctx.parentSide));

    ctx.parent->color = Color::black;
    ctx.grandparent->color = Color::red;
}

void RbTree::removeFix(TreeNode *node, Side side) {
    switch (checkRemove(node)) {
    case (RemoveCase::nodeIsNil):
        return;
    case (RemoveCase::nodeIsRed):
        node->color = Color::black;
        return;
    case (RemoveCase::nodeIsRoot):
        node->color = Color::black;
        return;
    }

    removeContext ctx = removeContext(node, side);
    if (ctx.bro->color == Color::red) {

        rotate(ctx.parent, ctx.side);
        ctx.parent->color = Color::red;
        ctx.bro->color = Color::black;
        ctx.bro = ctx.parent->child(oppoSide(ctx.side));
    }
    if (ctx.bro->left->color == Color::black &&
        ctx.bro->right->color == Color::black) {
        ctx.bro->color = Color::red;
        Side parentSide = Side::left;
        if (ctx.parent->parent != nil &&
            ctx.parent == ctx.parent->parent->right) {
            parentSide = Side::right;
        }
        return removeFix(ctx.parent, parentSide);
    }
    if (ctx.bro->child(ctx.side)->color == Color::red &&
        ctx.bro->child(oppoSide(ctx.side))->color == Color::black) {
        TreeNode *newBro = ctx.bro->child(ctx.side);
        rotate(ctx.bro, oppoSide(ctx.side));
        ctx.bro->color = Color::red;
        newBro->color = Color::black;
        ctx.bro = newBro;
    }

    rotate(ctx.parent, ctx.side);
    ctx.bro->color = ctx.parent->color;
    ctx.parent->color = Color::black;
    ctx.bro->child(oppoSide(ctx.side))->color = Color::black;
    return;
}

void RbTree::insert(const int v) {
    TreeNode *curr = root;
    TreeNode *parent = nil;
    while (curr != nil) {
        if (curr->value == v)
            return;
        parent = curr;
        curr = (v < curr->value) ? curr->left : curr->right;
    }

    TreeNode *node = new TreeNode(v);
    node->parent = parent;
    if (parent == nil) {
        root = node;
    } else if (v < parent->value) {
        parent->left = node;
    } else {
        parent->right = node;
    }
    insertFix(node);
}

void RbTree::remove(const int v) {
    TreeNode *node = find(v);
    if (node == nil) {
        return;
    }
    TreeNode *del = node;
    if (node->left != nil && node->right != nil) {

        del = node->right;
        while (del->left != nil) {
            del = del->left;
        }
        node->value = del->value;
    }

    if (del->left != nil) {
        replaceNode(del, del->left);
        del->left->color = Color::black;
        delete (del);
        return;
    }
    if (del->right != nil) {
        replaceNode(del, del->right);
        del->right->color = Color::black;
        delete (del);
        return;
    }
    if (del == this->root) {
        this->root = nil;
        delete (del);
        return;
    }

    Side delSide = (del == del->parent->left) ? Side::left : Side::right;
    replaceNode(del, nil);

    if (del->color == Color::red) {
        delete (del);
        return;
    }
    removeFix(del, delSide);
    delete (del);
}

void RbTree::bfsPrint() {

    std::queue<TreeNode *> queue;
    queue.push(this->root);
    while (!queue.empty()) {
        TreeNode *curr = queue.front();
        queue.pop();
        if (curr != nil) {
            queue.push(curr->left);
            queue.push(curr->right);
            std::cout << curr->value << ' ';
        }
    }
}

void RbTree::dfsPrint() {

    std::stack<TreeNode *> stack;
    stack.push(this->root);
    while (!stack.empty()) {
        TreeNode *curr = stack.top();
        stack.pop();
        if (curr != nil) {
            stack.push(curr->right);
            stack.push(curr->left);
            std::cout << curr->value << ' ';
        }
    }
}

bool RbTree::contains(int v) { return find(v) != nil; }

int RbTree::size() const {
    int count = 0;
    std::queue<TreeNode *> queue;
    queue.push(this->root);

    while (!queue.empty()) {
        TreeNode *curr = queue.front();
        queue.pop();
        if (curr != nil) {
            ++count;
            queue.push(curr->left);
            queue.push(curr->right);
        }
    }
    return count;
}

bool RbTree::validateNode(TreeNode *node, TreeNode *parent, long long low,
                          long long high, int &blackHeight) const {
    if (node == nil) {
        blackHeight = 1; // 把 nil 也看成一个黑色叶子
        return true;
    }

    if (node->parent != parent) {
        return false;
    }

    if (node->value <= low || node->value >= high) {
        return false; // 不满足二叉搜索树的大小关系
    }

    if (node->color == Color::red) {
        if (node->left != nil && node->left->color == Color::red) {
            return false;
        }
        if (node->right != nil && node->right->color == Color::red) {
            return false;
        }
    }

    int leftBlack = 0, rightBlack = 0;

    if (!validateNode(node->left, node, low, node->value, leftBlack) ||
        !validateNode(node->right, node, node->value, high, rightBlack)) {
        return false;
    }

    if (leftBlack != rightBlack) {
        return false; // 左右路径的黑高不一样
    }

    blackHeight = leftBlack + (node->color == Color::black ? 1 : 0);
    return true;
}

bool RbTree::validate() const {
    if (this->root == nil) {
        return true;
    }

    if (this->root->parent != nil || this->root->color != Color::black) {
        return false;
    }

    int blackHeight = 0;
    return validateNode(this->root, nil, std::numeric_limits<long long>::min(),
                        std::numeric_limits<long long>::max(), blackHeight);
}